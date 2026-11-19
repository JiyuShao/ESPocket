"""Read the existing Matt tracker without inventing execution Status values."""

from __future__ import annotations

import hashlib
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

from state import WorkflowError


TERMINAL = {"resolved", "retrospective-resolved"}
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def field(text, name):
    match = re.search(r"^\s*(?:\*\*)?" + re.escape(name) + r":(?:\*\*)?\s*(.*?)\s*$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def priority(text):
    """Return a stable numeric dispatch priority; absent values sort last."""
    value = field(text, "Priority") or field(text, "优先级")
    if not value:
        return 1000
    match = re.search(r"-?\d+", value)
    return int(match.group(0)) if match else 1000


def sequence(ticket):
    """Use the ticket's leading number, then its path as a stable tie-breaker."""
    match = re.match(r"(?:.*/)?(\d+)[-_]", ticket)
    return int(match.group(1)) if match else 10**9


def inside(root, relative):
    path = (Path(root) / relative).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise WorkflowError(f"Path escapes repository: {relative}")
    return path


def load(root):
    root = Path(root).resolve()
    result = {}
    if not (root / ".scratch").is_dir():
        return result
    for path in sorted(root.glob(".scratch/*/issues/*.md")):
        text = path.read_text()
        key = path.relative_to(root).as_posix()
        dependencies, external = [], []
        blocker = field(text, "Blocked by")
        if not re.match(r"^None(?:[.。\s]|$)", blocker, re.IGNORECASE):
            for destination in LINK.findall(blocker):
                parsed = urlsplit(destination.strip("<>"))
                target = (path.parent / unquote(parsed.path)).resolve()
                if parsed.scheme or not target.is_relative_to(root) or not target.is_file():
                    external.append(destination)
                else:
                    dependencies.append(target.relative_to(root).as_posix())
            remainder = LINK.sub("", blocker).strip(" .。,，;；:：、()（）")
            if remainder or not blocker:
                external.append(remainder or "Missing Blocked by field")
        result[key] = {"ticket": key, "title": text.splitlines()[0].lstrip("# "),
                       "status": field(text, "Status"), "dependencies": dependencies,
                       "external_blockers": external, "blocker_text": blocker,
                       "priority": priority(text), "sequence": sequence(key),
                       "ticket_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                       "updated_at": path.stat().st_mtime}
    return result


def cycle_paths(tickets):
    visiting, done, cycles = [], set(), {}
    def visit(key):
        if key in visiting:
            cycle = visiting[visiting.index(key):] + [key]
            for node in cycle:
                cycles[node] = cycle
            return
        if key in done or key not in tickets:
            return
        visiting.append(key)
        for dependency in tickets[key]["dependencies"]:
            visit(dependency)
        visiting.pop()
        done.add(key)
    for key in tickets:
        visit(key)
    return cycles


def reasons(root, ticket, tickets=None):
    tickets = tickets if tickets is not None else load(root)
    if ticket not in tickets:
        return ["Ticket does not exist"]
    item = tickets[ticket]
    waiting = []
    if item["status"] != "ready-for-agent":
        waiting.append("Matt responsibility: " + (item["status"] or "missing Status"))
    cycles = cycle_paths(tickets)
    if ticket in cycles:
        waiting.append("Dependency cycle: " + " -> ".join(cycles[ticket]))
    for dependency in item["dependencies"]:
        dependency_status = (tickets[dependency]["status"] if dependency in tickets else
                             field((Path(root) / dependency).read_text(), "Status"))
        if dependency_status not in TERMINAL:
            waiting.append("Dependency: " + dependency + " (" + dependency_status + ")")
    waiting.extend("External/ambiguous blocker: " + value for value in item["external_blockers"])
    return waiting


def scope_path(value):
    if not isinstance(value, str) or not value or Path(value).is_absolute():
        raise WorkflowError("Write scopes must be repository-relative paths")
    parts = Path(value).parts
    if any(part in {"..", ".git", ".agent-runtime"} or any(c in part for c in "*?[]") for part in parts):
        raise WorkflowError("Use literal file/directory scopes without traversal or generated state")
    return Path(value).as_posix().rstrip("/") or "."


def overlaps(left, right):
    return left == "." or right == "." or left == right or left.startswith(right + "/") or right.startswith(left + "/")
