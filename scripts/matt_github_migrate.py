#!/usr/bin/env python3
"""Import local .scratch tickets into Matt/GitHub Issues.

The default mode is a dry run. ``--write`` is an explicit, idempotent mutation
that creates missing labels and issues. Existing mappings are reused and never
recreated. This command does not delete or rewrite local files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS / "agents"))
sys.path.insert(0, str(SCRIPTS))

from github_api import GitHubAPI, GitHubAPIError  # noqa: E402
from tracker import field, load as load_scratch  # noqa: E402
from github_issues import issue_ticket  # noqa: E402

STATUS_LABELS = {
    "needs-triage": ("d4c5f9", "Matt triage decision is required"),
    "needs-info": ("fbca04", "More information is required"),
    "ready-for-agent": ("1d76db", "User-authorized agent work"),
    "ready-for-human": ("b60205", "Human or physical action is required"),
    "wontfix": ("ffffff", "Repository will not continue this work"),
    "resolved": ("0e8a16", "Ticket acceptance is complete"),
}


def _title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        if line.startswith("#"):
            return line.lstrip("# ").strip()[:256] or fallback
    return fallback


def _body(ticket: str, text: str, item: Mapping[str, Any]) -> str:
    status = str(item.get("status") or "")
    public_status = "resolved" if status == "retrospective-resolved" else status
    metadata = [
        f"<!-- espocket-ticket: {ticket} -->",
        f"<!-- espocket-status: {public_status} -->",
        f"<!-- espocket-source-sha256: {item['ticket_sha256']} -->",
    ]
    if status == "retrospective-resolved":
        metadata.append("<!-- espocket-history-status: retrospective-resolved -->")
    return "\n".join(metadata) + "\n\n" + text.rstrip() + "\n"


def _find_existing(issues: Sequence[Mapping[str, Any]]) -> dict[str, list[Mapping[str, Any]]]:
    result: dict[str, list[Mapping[str, Any]]] = {}
    for issue in issues:
        ticket = issue_ticket(issue)
        if ticket:
            result.setdefault(ticket, []).append(issue)
    return result


def plan(root: str | Path, api: GitHubAPI, *, write: bool) -> dict[str, Any]:
    root_path = Path(root).resolve()
    local = load_scratch(root_path)
    remote = api.issues(state="all")
    existing = _find_existing(remote)
    actions: list[dict[str, Any]] = []
    labels_to_create = [name for name in STATUS_LABELS if not any(item.get("name") == name for item in api.labels())]
    # Resolve duplicate markers before any mutation, so the write is fail-closed.
    duplicates = sorted(ticket for ticket, matches in existing.items() if len(matches) > 1)
    if duplicates:
        raise GitHubAPIError("conflict", "duplicate GitHub ticket markers: " + ", ".join(duplicates[:5]))
    for ticket, item in sorted(local.items()):
        matches = existing.get(ticket, [])
        status = str(item.get("status") or "")
        label = "resolved" if status == "retrospective-resolved" else status
        if label not in STATUS_LABELS:
            raise GitHubAPIError("protocol", f"unsupported local Matt status {status!r} for {ticket}")
        if matches:
            actions.append({"action": "existing", "ticket": ticket, "number": matches[0].get("number")})
            continue
        text = (root_path / ticket).read_text(encoding="utf-8")
        actions.append({
            "action": "create", "ticket": ticket, "title": _title(text, ticket),
            "status": label, "body_sha256": hashlib.sha256(_body(ticket, text, item).encode()).hexdigest(),
        })
    if write:
        for name in labels_to_create:
            color, description = STATUS_LABELS[name]
            api.create_label(name, color=color, description=description, write=True)
        for action in actions:
            if action["action"] != "create":
                continue
            ticket = action["ticket"]
            item = local[ticket]
            text = (root_path / ticket).read_text(encoding="utf-8")
            issue = api.create_issue(
                title=action["title"],
                body=_body(ticket, text, item),
                labels=[action["status"]],
                write=True,
            )
            action["number"] = issue["number"]
            if action["status"] in {"resolved", "wontfix"}:
                api.update_issue(issue["number"], state="closed", write=True)
            action["action"] = "created"
    return {
        "schema_version": 1,
        "state": "IMPORTED" if write else "PLANNED",
        "source": "scratch-to-github-issues",
        "local_ticket_count": len(local),
        "github_issue_count_before": len(remote),
        "labels_to_create": labels_to_create,
        "summary": {
            "existing": sum(action["action"] == "existing" for action in actions),
            "create": sum(action["action"] in {"create", "created"} for action in actions),
        },
        "actions": actions,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--owner", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = plan(args.root, GitHubAPI(args.owner, args.repo), write=args.write)
    except (GitHubAPIError, ValueError, OSError) as exc:
        print(f"error[{getattr(exc, 'category', 'input')}]: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
