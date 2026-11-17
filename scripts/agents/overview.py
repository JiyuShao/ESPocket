"""Read-only projection of authoritative Matt files and local execution facts."""

from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path

try:
    from .state import now, WorkflowError
    from . import tracker
except ImportError:
    from state import now, WorkflowError
    import tracker


def age_seconds(timestamp):
    return (datetime.now(timezone.utc) - datetime.fromisoformat(timestamp)).total_seconds()


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def project(store, stale_after=300):
    with store.transaction() as db:
        facts = {kind: store.rows(db, kind) for kind in
                 ("control", "claim", "operation", "queue", "ticket-control", "delivery", "check", "review", "integration", "batch", "build", "device", "device_attempt", "execution-status", "task-execution", "execution-lock")}
    if facts["device"]:
        from device import device_status
        facts["device"] = device_status(store)
    coordinator = next((item for item in facts["control"] if item.get("type") == "coordinator"), None)
    tickets = tracker.load(store.root)
    selected = [item for key, item in tickets.items() if not coordinator or any(
        key.startswith(effort + "/issues/") for effort in coordinator.get("efforts", []))]
    selected_keys = {item["ticket"] for item in selected}
    execution_rows = []
    for item in facts["execution-status"]:
        if selected_keys and item["ticket"] not in selected_keys:
            continue
        execution_rows.append({**item, "matt_status": tickets.get(item["ticket"], {}).get("status", "UNKNOWN")})
    facts["execution-status"] = execution_rows
    facts["task-execution"] = [
        {**item, "matt_status": tickets.get(item["ticket"], {}).get("status", "UNKNOWN")}
        for item in facts["task-execution"]
        if not selected_keys or item.get("ticket") in selected_keys
    ]
    for item in selected:
        item["waiting"] = tracker.reasons(store.root, item["ticket"], tickets)
        queue = next((row for row in facts["queue"] if row["ticket"] == item["ticket"]), None)
        control = next((row for row in facts["ticket-control"] if row["ticket"] == item["ticket"]), None)
        if queue:
            item.update(waiting_since=queue["waiting_since"], selection_reason=
                        f"priority={queue['priority']}; waiting_since={queue['waiting_since']}; sequence={queue['sequence']}")
        if control and control.get("state") == "paused":
            item["waiting"].append("Ticket paused: " + control.get("reason", "pause requested"))
    for claim in facts["claim"]:
        if claim["status"] != "released":
            claim["activity"] = "STALE — retains occupancy" if age_seconds(claim["updated_at"]) > stale_after else claim["status"]
        else:
            claim["activity"] = "released / " + claim.get("result", "unknown")
    events = store.events()
    for kind in ("delivery", "check", "review", "integration", "batch", "build", "device_attempt"):
        for fact in facts[kind]:
            try:
                from integration import immutable, verify_logs, candidate_manifest
                identifier = Path(fact.get("record_path", "")).stem
                with store.transaction() as db:
                    verified = immutable(store, db, kind, identifier)
                if kind in {"check", "integration", "build"}:
                    verify_logs(verified)
                    if verified.get("status") in {"passed", "integrated", "built_candidate"} and not verified.get("results"):
                        raise WorkflowError("Missing executed command results")
                if kind == "build" and verified.get("status") == "built_candidate":
                    if candidate_manifest(verified["candidate"]["directory"]) != verified["candidate"]:
                        raise WorkflowError("Candidate identity changed")
                if kind == "device_attempt" and verified.get("report_sha256"):
                    report = Path(verified["report_path"])
                    if not report.is_file() or hashlib.sha256(report.read_bytes()).hexdigest() != verified["report_sha256"]:
                        raise WorkflowError("Device report changed")
                fact["record_integrity"] = "verified"
            except (WorkflowError, OSError, ValueError, KeyError, TypeError):
                fact["record_integrity"] = "STALE / missing or changed evidence"
    return {"primary_root": str(store.root), "tickets": selected, "facts": facts, "events": events}


def html_view(data, generated_at):
    facts, root = data["facts"], Path(data["primary_root"])
    def esc(value):
        return html.escape(str(value))
    def link(path, label):
        return "<a href='" + esc(Path(path).absolute().as_uri()) + "'>" + esc(label) + "</a>"
    def table(headers, rows):
        return ("<div class='scroll'><table><thead><tr>" + "".join("<th>" + esc(h) + "</th>" for h in headers) +
                "</tr></thead><tbody>" + "".join("<tr>" + "".join("<td>" + value + "</td>" for value in row) + "</tr>" for row in rows) +
                "</tbody></table></div>")
    def panel(title, body):
        return "<section><h2>" + esc(title) + "</h2>" + body + "</section>"
    coordinator = next((item for item in facts["control"] if item.get("type") == "coordinator"), {})
    budget = next((item for item in facts["control"] if item.get("type") == "budget"), {})
    occupied = {}
    for item in facts["claim"] + facts["operation"]:
        if item["status"] != "released":
            for key, value in item["resources"].items():
                occupied[key] = occupied.get(key, 0) + value
    body = panel("协调与预算", "<p>Owner: " + esc(coordinator.get("owner", "未初始化")) + " · generation " +
                 esc(coordinator.get("generation", "—")) + " · 停止新领取: " + esc(coordinator.get("stopping", False)) + "</p>" +
                 table(["资源", "当前占用", "预算"], [[esc(key), esc(occupied.get(key, 0)), esc(budget.get(key, "—"))]
                      for key in ("workers", "cpu", "memory_mb", "disk_mb", "builds", "integration")]))
    body += panel("Matt 原票：需求、设计与责任", table(["原票", "Status", "依赖／待决定", "来源更新时间 UTC"], [
        [link(root / item["ticket"], item["title"]), esc(item["status"]),
         esc("; ".join(item["waiting"]) or "就绪；领取另核对写入范围与预算"),
         esc(datetime.fromtimestamp(item["updated_at"], timezone.utc).isoformat(timespec="seconds"))]
        for item in data["tickets"]]))
    body += panel("交付阶段与执行观察（Orchestrator 写入，Tech Lead 只读）", table(
        ["原票", "Matt Status", "Delivery Stage", "Execution Observation", "等待谁", "Lane", "Candidate", "Device Task", "资源", "阻塞／下一步"], [
        [link(root / row["ticket"], row["ticket"]), esc(row.get("matt_status", "UNKNOWN")),
         esc(row.get("delivery_stage_label", "—")),
         esc(row.get("execution_observation", "planned")), esc(row.get("waiting_for", "none")),
         esc(row.get("lane", "—")),
         esc(row.get("candidate_id") or "—"), esc(row.get("device_task_id") or "—"),
         esc(", ".join(row.get("resources", [])) or "—"),
         esc(json.dumps(row.get("blocker"), ensure_ascii=False) if row.get("blocker") else "—")]
        for row in facts["execution-status"]]))
    body += panel("Workflow Board / TaskExecution", table(
        ["ID", "原票", "依赖", "执行者", "资源", "下一步"], [
        [esc(row.get("id")), esc(row.get("ticket")),
         esc(", ".join(row.get("dependencies", [])) or "—"), esc(row.get("executor") or "待绑定"),
         esc(", ".join(row.get("resources", [])) or "—"), esc(row.get("next_action") or "—")]
        for row in facts["task-execution"]]))
    body += panel("并行任务", table(["任务／执行者", "活动", "分支／精确基线", "最近活动", "下一步"], [
        [link(root / item["ticket"], item["owner"] + " · " + item["ticket"]), esc(item["activity"]),
         esc(item["branch"] + " / " + item["baseline"]), esc(item["updated_at"]), esc(item["next_step"])]
        for item in facts["claim"]]))
    body += panel("派生执行与共享作业", table(["Owner", "工作", "状态", "资源", "开始时间 UTC"], [
        [esc(item["owner"]), esc(item["description"]), esc(item["status"]),
         esc(json.dumps(item["resources"], ensure_ascii=False)), esc(item["created_at"])]
        for item in facts["operation"]]))
    matrix = []
    for batch in facts["batch"]:
        check = next((item for item in facts["check"] if item.get("id") == batch.get("check_id")), {})
        builds = [item for item in facts["build"] if item.get("batch_id") == batch.get("id")]
        def result(item):
            return item.get("status", "NOT_RUN") if item.get("record_integrity") == "verified" else "STALE / missing record"
        build_result = "; ".join(result(item) for item in builds) or "NOT_RUN"
        attempts = [item for item in facts["device_attempt"] if item.get("batch") == batch.get("id")]
        synthetic = "; ".join(result(item) for item in attempts if item.get("stage") == "test") or "NOT_RUN"
        matrix.append([esc(batch.get("id", "unknown")), esc(batch.get("commit", "")), esc(result(check) if check else "NOT_RUN"),
                       esc(build_result), esc(synthetic), "NOT_RUN · 见原票", "NOT_RUN · 见原票", "NOT_RUN · 见原票"])
    body += panel("候选证据矩阵", "<p>每列分别成立。RECORDED 仅代表执行记录；物理、视觉与资源结论仍由原验收票持有。</p>" +
                  table(["批次", "代码组合", "组合 Host", "完整构建", "合成输入", "物理", "视觉", "资源"], matrix))
    evidence = []
    for kind in ("delivery", "check", "review", "integration", "batch", "build", "device_attempt"):
        for item in facts[kind]:
            evidence.append([esc(kind), link(item["record_path"], item.get("id", "record")),
                             esc(item.get("commit", item.get("source_commit", "—"))),
                             esc(item.get("status", "NOT_RUN")), esc(item["record_integrity"])])
    body += panel("不可变记录：失败与重跑逐次保留", table(["类型", "来源", "精确版本", "结果", "完整性"], evidence))
    devices = []
    for item in facts["device"]:
        devices.append([esc(item.get("device_id", "—")), esc(item.get("holder", "—")), esc(item.get("state", "—")),
                        esc(item.get("batch", "—")), esc(item.get("observed_image", "NOT_RUN")),
                        esc(item.get("recovery_reason", "人工与物理待办见原票"))])
    body += panel("设备预约与人工待办", table(["设备", "持有者", "状态", "批次", "观察镜像", "恢复／人工待办"], devices) +
                  ("<p>尚无预约。真机验收 NOT_RUN。</p>" if not devices else ""))
    body += panel("最近事件", table(["序号／UTC", "事件", "内容"], [[esc(str(item["seq"]) + " / " + item["at"]),
                   esc(item["kind"]), esc(json.dumps(item["payload"], ensure_ascii=False))] for item in data["events"]]))
    return ("<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>ESPocket Agent 概览</title>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'><style>"
            ":root{color-scheme:light dark}*{box-sizing:border-box}body{max-width:1540px;margin:0 auto;padding:32px 28px;"
            "font:14px/1.65 system-ui,sans-serif;background:#10151d;color:#e1e8f3}header{margin-bottom:30px}h1{font-size:32px;margin:0}"
            "h2{font-size:19px;margin:0 0 16px}p,small{color:#b7c4d6}section{border:1px solid #303e51;border-radius:14px;"
            "padding:22px;margin:18px 0;background:#17202c}a{color:#8fc8ff}.scroll{overflow:auto}table{border-collapse:collapse;width:100%;"
            "text-align:left}th,td{padding:11px 13px;border-bottom:1px solid #304054;vertical-align:top}th{white-space:nowrap;color:#b7c4d6}"
            "td{overflow-wrap:anywhere;min-width:100px;max-width:480px}.flow{display:flex;gap:12px;flex-wrap:wrap;margin-top:22px}"
            ".flow span{padding:9px 15px;border-radius:8px;border:1px solid #4a6384;background:#21334c}"
            "@media(prefers-color-scheme:light){body{background:#f4f7fb;color:#142236}section{background:white;border-color:#ced8e6}"
            "p,small,th{color:#51637b}a{color:#165baf}.flow span{background:#e9f1fc}th,td{border-color:#dce4ee}}"
            "</style><header><h1>ESPocket Agent 概览</h1><p>Matt 是需求与设计入口 · 原票持有验收 · 此页只读</p>"
            "<small>生成于 " + esc(generated_at) + " · 静态快照，运行 overview 刷新 · 超过五分钟无活动显示 STALE</small>"
            "<div class='flow'><span>用户 → Matt</span><span>N 条隔离执行线</span><span>1 条集成线</span>"
            "<span>1 个完整构建槽位</span><span>1 台真机串行验收</span></div></header>" + body + "</html>")


def markdown(data):
    facts = data["facts"]
    root = Path(data["primary_root"])
    lines = ["# ESPocket Agent 概览", "", "只读投影。需求、设计、责任与验收条件仍以 Matt 原票为准；修改原票后重新生成。", "",
             "## 协调与资源", ""]
    for item in facts["control"]:
        lines += ["```json", json.dumps(item, ensure_ascii=False, indent=2), "```", ""]
    occupied = {}
    for item in facts["claim"] + facts["operation"]:
        if item["status"] != "released":
            for key, value in item["resources"].items():
                occupied[key] = occupied.get(key, 0) + value
    lines += ["当前占用：`" + json.dumps(occupied, ensure_ascii=False) + "`", "", "## Matt 需求／设计／责任", "",
              "| 原票 | 责任状态 | 依赖或待决定事项 | 来源修改时间（UTC） |", "|---|---|---|---|"]
    for ticket in data["tickets"]:
        path = root / ticket["ticket"]
        updated = datetime.fromtimestamp(ticket["updated_at"], timezone.utc).isoformat(timespec="seconds")
        lines.append(f"| [{cell(ticket['title'])}](<{path}>) | {cell(ticket['status'])} | "
                     f"{cell('; '.join(ticket['waiting']) or '依赖已解除；领取仍需核对范围与预算')} | {updated} |")
    lines += ["", "## Delivery Stage / Execution Observation", "", "Matt Status 与 Delivery Stage 分开记录；Execution Observation 只解释执行事实，不创建第二套主状态。", "",
              "| 原票 | Matt Status | Delivery Stage | Execution Observation | 等待谁 | Lane | Candidate | Device Task | 资源 | 阻塞／下一步 |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for item in facts["execution-status"]:
        blocker = json.dumps(item.get("blocker"), ensure_ascii=False) if item.get("blocker") else "—"
        lines.append("| " + " | ".join(cell(value) for value in
                     (item["ticket"], item.get("matt_status", "UNKNOWN"),
                      item.get("delivery_stage_label", "—"),
                      item.get("execution_observation", "planned"), item.get("waiting_for", "none"),
                      item.get("lane", "—"), item.get("candidate_id") or "—",
                      item.get("device_task_id") or "—", ", ".join(item.get("resources", [])) or "—", blocker)) + " |")
    lines += ["", "## Workflow Board / TaskExecution", "", "TaskExecution 记录每张票的一次实际执行尝试；重试保留旧尝试。", "",
              "| ID | 原票 | 依赖 | 执行者 | 资源 | 下一步 |", "|---|---|---|---|---|---|"]
    for item in facts["task-execution"]:
        lines.append("| " + " | ".join(cell(value) for value in
                     (item.get("id"), item.get("ticket"), ", ".join(item.get("dependencies", [])) or "—",
                      item.get("executor") or "待绑定", ", ".join(item.get("resources", [])) or "—",
                      item.get("next_action") or "—")) + " |")
    lines += ["", "## 并行执行", "", "| 任务／Owner | 活动 | 分支／基线 | 最近活动 | 下一步 |", "|---|---|---|---|---|"]
    for item in facts["claim"]:
        lines.append("| " + " | ".join(cell(value) for value in
                     (item["ticket"] + " / " + item["owner"], item["activity"], item["branch"] + " / " + item["baseline"],
                      item["updated_at"], item["next_step"])) + " |")
    lines += ["", "## 派生执行与共享作业", "", "| Owner | 工作 | 状态 | 资源 | 开始时间 UTC |", "|---|---|---|---|---|"]
    for item in facts["operation"]:
        lines.append("| " + " | ".join(cell(value) for value in
                     (item["owner"], item["description"], item["status"], json.dumps(item["resources"], ensure_ascii=False),
                      item["created_at"])) + " |")
    lines += ["", "## 独立证据", "", "每一行是独立记录；失败保留，skip／缺报告／物理待办不算通过。Host 通过不提升为真机通过。", "",
              "| 类型 | 记录／精确版本 | 结果 | 完整性 | 来源 |", "|---|---|---|---|---|"]
    for kind in ("delivery", "check", "review", "integration", "batch", "build", "device_attempt"):
        for item in facts[kind]:
            identity = item.get("id", item.get("commit", item.get("batch_id", "unknown")))
            result = item.get("status", item.get("result", "NOT_RUN"))
            path = item.get("record_path", "")
            lines.append(f"| {kind} | {cell(identity)} / {cell(item.get('commit', item.get('source_commit', '')))} | "
                         f"{cell(result)} | {item['record_integrity']} | [record](<{path}>) |")
    lines += ["", "## 当前设备与人工待办", ""]
    if not facts["device"]:
        lines.append("NOT_RUN：尚无设备预约；真机合成输入、物理、视觉与资源验收分别保持待验。")
    for item in facts["device"]:
        lines += ["```json", json.dumps(item, ensure_ascii=False, indent=2), "```"]
    lines += ["", "## 最近事件", "", "| 序号／UTC | 事件 | 内容 |", "|---|---|---|"]
    for event in data["events"]:
        lines.append(f"| {event['seq']} / {event['at']} | {event['kind']} | {cell(json.dumps(event['payload'], ensure_ascii=False))} |")
    return "\n".join(lines) + "\n"


def generate(store, output=None):
    data = project(store)
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
    fingerprint = hashlib.sha256(encoded).hexdigest()
    target = Path(output).resolve() if output else store.runtime_dir / "overview.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    previous = store.runtime_dir / "overview-source.sha256"
    changed = not previous.exists() or previous.read_text() != fingerprint
    text = markdown(data)
    if target.suffix == ".md":
        content = text
    else:
        content = html_view(data, now())
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(content)
    temporary.replace(target)
    previous.write_text(fingerprint)
    return {"path": str(target), "changed": changed, "generated_at": now(), "source_sha256": fingerprint}

# Execution observations use an independent read-only path; legacy projection stays intact.
import argparse
from contextlib import contextmanager
import sqlite3
import subprocess

try:
    from . import execution_status
    from .state import Store, primary_root
except ImportError:
    import execution_status
    from state import Store, primary_root

class _ReadOnlyJournal:
    """The read interface needed by history; deliberately never calls Store.__init__."""
    read = staticmethod(Store.read)

    def __init__(self, root):
        self.root = primary_root(root)
        self.runtime_dir = self.root / ".agent-runtime"
        self.db_path = self.runtime_dir / "state.sqlite3"
        self._active = None
        if not self.db_path.is_file():
            raise WorkflowError("Existing journal required; overview does not initialize a database")

    @contextmanager
    def transaction(self):
        if self._active is not None:
            yield self._active
            return
        db = sqlite3.connect(self.db_path.as_uri() + "?mode=ro", timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            self._active = db
            yield db
        finally:
            self._active = None
            db.close()


def execution_projection(root, execution_id=None):
    journal = _ReadOnlyJournal(root)
    with journal.transaction() as db:
        indexed = execution_status.records(journal, db)
        identifiers = set()
        for row in indexed:
            if (not isinstance(row, dict) or not isinstance(row.get("execution_id"), str)
                    or type(row.get("revision")) is not int or row["revision"] < 1):
                raise WorkflowError("Invalid execution record in journal")
            identifiers.add(row["execution_id"])
        if execution_id is not None:
            if execution_id not in identifiers:
                raise WorkflowError("Unknown execution: " + execution_id)
            identifiers = {execution_id}
        summaries = []
        for identifier in sorted(identifiers):
            chain = execution_status.history(journal, identifier)
            if not chain:
                raise WorkflowError("Execution disappeared during overview; retry the query")
            for row in chain:
                if not isinstance(row.get("status"), str) or row["status"] not in execution_status.TRANSITIONS:
                    raise WorkflowError("Unknown recorded execution status")
            latest = chain[-1]
            if (any(not isinstance(latest.get(key), str) or not latest[key].strip()
                    for key in ("ticket", "activity", "created_at", "coordinator_owner"))
                    or latest["activity"] not in execution_status.ACTIVITIES
                    or type(latest.get("coordinator_generation")) is not int
                    or latest["coordinator_generation"] < 1
                    or not isinstance(latest.get("limitations"), list) or not latest["limitations"]
                    or any(not isinstance(item, str) or not item.strip() for item in latest["limitations"])):
                raise WorkflowError("Invalid execution summary fields")
            observation = latest.get("observation") or {}
            summaries.append({"execution_id": identifier, "record_id": latest["id"],
                "revision": latest["revision"], "recorded_status": latest["status"],
                "ticket": latest["ticket"], "activity": latest["activity"],
                "observed_at": observation.get("observed_at", latest["created_at"]),
                "recorded_at": latest["created_at"],
                "coordinator_owner": latest["coordinator_owner"],
                "coordinator_generation": latest["coordinator_generation"],
                "admission": latest.get("admission"), "limitations": latest["limitations"]})
        return {"schema_version": 1, "root": str(journal.root), "read_only": True,
                "queried_at": now(), "interpretation": "Recorded observations; not current live activity",
                "executions": summaries}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]), help="Repository/worktree; defaults to checkout containing this tool")
    parser.add_argument("--execution", help="Select an existing execution; default lists every execution")
    args = parser.parse_args(argv)
    try:
        value = execution_projection(args.root, args.execution)
        print(json.dumps(value, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, OSError, sqlite3.Error, subprocess.SubprocessError,
            KeyError, IndexError, TypeError, AttributeError) as error:
        print(json.dumps({"error": "Cannot read execution overview: " + str(error)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
