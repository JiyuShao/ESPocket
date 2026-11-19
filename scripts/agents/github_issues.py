"""Read-only Matt/GitHub Issue projection and .scratch consistency checks.

This module is deliberately an observation boundary. It never creates or edits
GitHub issues, changes labels, consumes execution events, or dispatches work.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from github_api import GitHubAPI, GitHubAPIError
from tracker import field, load as load_scratch


TICKET_MARKER_PREFIX = "<!-- espocket-ticket:"
TICKET_MARKER_RE = re.compile(r"<!--\s*espocket-ticket:\s*([^\s]+)\s*-->")
MATT_STATUSES = (
    "needs-triage",
    "needs-info",
    "ready-for-agent",
    "ready-for-human",
    "wontfix",
    "resolved",
)


@dataclass(frozen=True)
class IssueProjection:
    number: int
    title: str
    state: str
    labels: tuple[str, ...]
    ticket: str | None


def ticket_marker(ticket: str) -> str:
    if not ticket or Path(ticket).is_absolute() or "\\n" in ticket or "\\r" in ticket:
        raise ValueError("ticket marker must be a repository-relative single-line path")
    return f"{TICKET_MARKER_PREFIX} {Path(ticket).as_posix()} -->"


def issue_ticket(issue: Mapping[str, Any]) -> str | None:
    match = TICKET_MARKER_RE.search(str(issue.get("body") or ""))
    return match.group(1) if match else None


def _labels(issue: Mapping[str, Any]) -> tuple[str, ...]:
    values: list[str] = []
    for label in issue.get("labels") or ():
        if isinstance(label, Mapping) and isinstance(label.get("name"), str):
            values.append(label["name"])
        elif isinstance(label, str):
            values.append(label)
    return tuple(sorted(set(values)))


def project_issue(issue: Mapping[str, Any]) -> IssueProjection:
    number = issue.get("number")
    if type(number) is not int or number < 1:
        raise ValueError("GitHub issue number must be a positive integer")
    return IssueProjection(
        number=number,
        title=str(issue.get("title") or ""),
        state=str(issue.get("state") or ""),
        labels=_labels(issue),
        ticket=issue_ticket(issue),
    )


def _load_local_source(root: Path) -> dict[str, dict[str, Any]]:
    """Load the active local tracker or its immutable post-cutover manifest."""
    scratch = root / ".scratch"
    if scratch.is_dir():
        return load_scratch(root)
    manifest_path = root / "docs/migrations/scratch-github-issue-map.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    rows = manifest.get("mappings")
    if not isinstance(rows, list):
        return {}
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, Mapping) or not isinstance(row.get("ticket"), str):
            continue
        result[row["ticket"]] = {
            "ticket": row["ticket"],
            "title": str(row.get("title") or ""),
            "status": str(row.get("source_status") or row.get("status") or ""),
            "ticket_sha256": str(row.get("source_sha256") or ""),
        }
    return result


def _local_status(item: Mapping[str, Any]) -> str:
    value = str(item.get("status") or "")
    if value == "retrospective-resolved":
        return "resolved"
    return value if value in MATT_STATUSES else "unknown"


def _remote_status(issue: IssueProjection) -> str:
    matches = [label for label in issue.labels if label in MATT_STATUSES]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        return "ambiguous"
    if issue.state == "closed":
        return "closed-without-matt-status"
    return "missing"


def consistency_report(root: str | Path, issues: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Compare local tickets to mapped GitHub issues without mutating either side."""
    root_path = Path(root).resolve()
    local = _load_local_source(root_path)
    remote = [project_issue(issue) for issue in issues]
    by_ticket: dict[str, list[IssueProjection]] = defaultdict(list)
    unmarked: list[int] = []
    for issue in remote:
        if issue.ticket:
            by_ticket[issue.ticket].append(issue)
        else:
            unmarked.append(issue.number)

    rows: list[dict[str, Any]] = []
    for ticket, item in sorted(local.items()):
        matches = by_ticket.get(ticket, [])
        statuses = [_remote_status(issue) for issue in matches]
        row = {
            "ticket": ticket,
            "local_title": item["title"],
            "local_status": _local_status(item),
            "local_status_raw": item["status"],
            "local_sha256": item["ticket_sha256"],
            "github_numbers": [issue.number for issue in matches],
            "github_titles": [issue.title for issue in matches],
            "github_statuses": statuses,
            "missing_on_github": not matches,
            "duplicate_on_github": len(matches) > 1,
            "title_mismatch": bool(matches) and any(issue.title != item["title"] for issue in matches),
            "status_mismatch": bool(matches) and any(status != _local_status(item) for status in statuses),
        }
        rows.append(row)

    duplicate_markers = sorted(ticket for ticket, matches in by_ticket.items() if len(matches) > 1)
    mapped = sum(bool(row["github_numbers"]) for row in rows)
    return {
        "schema_version": 1,
        "state": "OBSERVED",
        "source": "scratch-and-github-read-only",
        "local": {
            "ticket_count": len(local),
            "effort_count": len({ticket.split("/", 2)[1] for ticket in local if ticket.count("/") >= 2}),
        },
        "github": {
            "issue_count": len(remote),
            "mapped_ticket_count": mapped,
            "unmarked_issue_numbers": unmarked,
            "duplicate_ticket_markers": duplicate_markers,
        },
        "summary": {
            "missing_on_github": sum(row["missing_on_github"] for row in rows),
            "duplicate_on_github": sum(row["duplicate_on_github"] for row in rows),
            "title_mismatch": sum(row["title_mismatch"] for row in rows),
            "status_mismatch": sum(row["status_mismatch"] for row in rows),
        },
        "tickets": rows,
    }


def observe(root: str | Path, api: GitHubAPI, *, state: str = "all") -> dict[str, Any]:
    """Fetch issues and return an observation report, preserving safe failures."""
    try:
        issues = api.issues(state=state)
    except GitHubAPIError as exc:
        return {
            "schema_version": 1,
            "state": "UNAVAILABLE",
            "source": "github-read-only",
            "error": {"category": exc.category, "message": str(exc)},
        }
    return consistency_report(root, issues)


def main(argv: Sequence[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--owner", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--state", default="all", choices=("open", "closed", "all"))
    args = parser.parse_args(argv)
    report = observe(args.root, GitHubAPI(args.owner, args.repo), state=args.state)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if report["state"] == "OBSERVED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
