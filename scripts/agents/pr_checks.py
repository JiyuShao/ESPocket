#!/usr/bin/env python3
"""Read PR CI evidence and return actions for the existing execution cycle.

This adapter owns no queue, retries, journal, timer, dispatch or remote writes.
Observe and plan are separate so the exact remote input can be retained.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fnmatch import fnmatchcase
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from github_api import GitHubAPI, GitHubAPIError

SHA = re.compile(r"[0-9a-f]{40}", re.IGNORECASE)
FAILURES = {"failure", "cancelled", "timed_out", "action_required", "startup_failure", "stale"}
RUNNING = {"queued", "in_progress", "waiting", "pending", "requested"}


def instant(value):
    if not isinstance(value, str):
        raise ValueError("evidence requires an ISO timestamp")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("evidence timestamps require timezone")
    return result


def full_sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError("full commit SHA required")
    return value.lower()


def pages(api, path):
    rows = []
    for page in range(1, 101):
        value = api._request("GET", f"{path}?per_page=100&page={page}")
        if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
            raise ValueError("invalid GitHub list response")
        rows.extend(value)
        if len(value) < 100:
            return rows
    raise ValueError("GitHub pagination safety limit exceeded")


def check_runs(api, prefix, head):
    rows = []
    for page in range(1, 101):
        value = api._request("GET", f"{prefix}/commits/{head}/check-runs?filter=all&per_page=100&page={page}")
        batch = value.get("check_runs") if isinstance(value, dict) else None
        total = value.get("total_count") if isinstance(value, dict) else None
        if not isinstance(batch, list) or type(total) is not int or total < 0 or any(
                not isinstance(row, dict) for row in batch):
            raise ValueError("invalid check-run response")
        rows.extend(batch)
        if len(batch) < 100 or len(rows) >= total:
            if len(rows) != total or len({row.get("id") for row in rows}) != total:
                raise ValueError("incomplete or changing check-run evidence; observe again")
            return rows
    raise ValueError("GitHub check-run pagination safety limit exceeded")


def compare_files(api, prefix, base, head):
    """Return files after proving the complete, bounded exact push interval."""
    path = f"{prefix}/compare/{quote(base)}...{quote(head)}?per_page=100"

    def ancestry(value):
        if not isinstance(value, dict):
            raise ValueError("complete push changed-file evidence required")
        if value.get("status") not in {"ahead", "identical"}:
            raise ValueError("push base must be an ancestor of the PR head")
        for field in ("ahead_by", "behind_by", "total_commits"):
            if type(value.get(field)) is not int or value[field] < 0:
                raise ValueError("complete push ancestry evidence required")
        if value["behind_by"] != 0 or value["ahead_by"] != value["total_commits"]:
            raise ValueError("inconsistent push ancestry evidence")
        base_commit = value.get("base_commit")
        merge_base_commit = value.get("merge_base_commit")
        if not isinstance(base_commit, dict) or full_sha(base_commit.get("sha")) != base:
            raise ValueError("compare base SHA evidence mismatch")
        if not isinstance(merge_base_commit, dict) or full_sha(merge_base_commit.get("sha")) != base:
            raise ValueError("compare merge-base SHA evidence mismatch")
        return (value["status"], value["ahead_by"], value["behind_by"], value["total_commits"])

    value = api._request("GET", path + "&page=1")
    identity = ancestry(value)
    total = value["total_commits"]
    # Match the existing adapters' 100-page / 100-row bound. Never accept a
    # truncated prefix, including one whose final item happens to equal head.
    if total > 10000:
        raise ValueError("GitHub compare pagination safety limit exceeded")
    files = value.get("files")
    if not isinstance(files, list) or any(
            not isinstance(item, dict) or not isinstance(item.get("filename"), str)
            for item in files):
        raise ValueError("complete push changed-file evidence required")
    if total == 0:
        if base != head or value["status"] != "identical":
            raise ValueError("empty compare interval must be identical")
        if files:
            raise ValueError("identical compare interval must have no changed files")
    elif value["status"] != "ahead":
        raise ValueError("nonempty compare interval must be ahead")
    # GitHub only includes the changed files on page one, capped at 300.
    # Commit pagination cannot establish that a capped file list is complete.
    if len(files) >= 300:
        raise ValueError("GitHub compare file list may be truncated; observe again")
    commit_shas = []
    seen = set()
    for page in range(1, max(1, (total + 99) // 100) + 1):
        if page > 1:
            value = api._request("GET", path + f"&page={page}")
            if ancestry(value) != identity:
                raise ValueError("changing push ancestry evidence; observe again")
        commits = value.get("commits")
        expected = min(100, total - len(commit_shas))
        if not isinstance(commits, list) or len(commits) != expected or any(
                not isinstance(item, dict) for item in commits):
            raise ValueError("complete push commit evidence required")
        batch = [full_sha(item.get("sha")) for item in commits]
        if len(set(batch)) != len(batch) or seen.intersection(batch):
            raise ValueError("duplicate push commit evidence; observe again")
        seen.update(batch)
        commit_shas.extend(batch)
    if total and commit_shas[-1] != head:
        raise ValueError("compare head SHA evidence mismatch")
    return [item["filename"] for item in files]


def workflow_runs(api, prefix, head):
    rows = []
    for page in range(1, 101):
        value = api._request("GET", f"{prefix}/actions/runs?head_sha={head}&per_page=100&page={page}")
        batch = value.get("workflow_runs") if isinstance(value, dict) else None
        total = value.get("total_count") if isinstance(value, dict) else None
        if not isinstance(batch, list) or type(total) is not int or total < 0 or any(
                not isinstance(row, dict) for row in batch):
            raise ValueError("invalid workflow-run response")
        rows.extend(batch)
        if len(batch) < 100 or len(rows) >= total:
            if len(rows) != total or len({row.get("id") for row in rows}) != total:
                raise ValueError("incomplete or changing workflow-run evidence; observe again")
            return rows
    raise ValueError("GitHub workflow pagination safety limit exceeded")


def validate_policy(policy):
    """Validate configuration even when cloud execution is explicitly disabled."""
    if not isinstance(policy, dict):
        raise ValueError("CI policy must be an object")
    mode = policy.get("cloud_ci", "required")
    if not isinstance(mode, str) or mode not in {"required", "user_disabled"}:
        raise ValueError("cloud_ci must be required or user_disabled")
    if mode == "user_disabled" and any(
            not isinstance(policy.get(key), str) or not policy[key].strip()
            for key in ("decision_id", "reason")):
        raise ValueError("user_disabled requires decision_id and reason")
    required = policy.get("required_checks")
    if not isinstance(required, list) or not required or any(
            not isinstance(x, str) or not x.strip() for x in required):
        raise ValueError("explicit nonempty required_checks policy required")
    conditional = policy.get("conditional_checks", [])
    if not isinstance(conditional, list):
        raise ValueError("conditional_checks must be a list")
    for rule in conditional:
        if (not isinstance(rule, dict) or not isinstance(rule.get("name"), str) or not rule["name"] or
                not isinstance(rule.get("paths"), list) or not rule["paths"] or
                any(not isinstance(x, str) or not x for x in rule["paths"])):
            raise ValueError("invalid conditional check policy")
    suites = policy.get("required_suites", [])
    if not isinstance(suites, list):
        raise ValueError("required_suites must be a list")
    for rule in suites:
        if (not isinstance(rule, dict) or not isinstance(rule.get("workflow"), str) or not rule["workflow"] or
                not isinstance(rule.get("events"), list) or not rule["events"] or
                any(not isinstance(e, str) or e not in {"push", "pull_request", "merge_group", "workflow_dispatch"}
                    for e in rule["events"]) or
                not isinstance(rule.get("checks"), list) or not rule["checks"] or
                any(not isinstance(n, str) or not n for n in rule["checks"]) or
                ("paths" in rule and (not isinstance(rule["paths"], list) or
                 any(not isinstance(x, str) or not x for x in rule["paths"])) )):
            raise ValueError("invalid required suite policy")
    accepted = policy.get("accepted_conclusions", {})
    if not isinstance(accepted, dict) or any(
            not isinstance(name, str) or not isinstance(values, list) or not values or
            any(not isinstance(v, str) or v not in {"success", "neutral", "skipped"} for v in values)
            for name, values in accepted.items()):
        raise ValueError("only explicit success/neutral/skipped policies are supported")
    if "require_integrated_publication" in policy and type(policy["require_integrated_publication"]) is not bool:
        raise ValueError("require_integrated_publication must be boolean")
    return mode == "user_disabled"


def pr_identity(pr, repository, number):
    if not isinstance(pr, dict) or pr.get("number") != number:
        raise ValueError("PR identity mismatch")
    if pr.get("base", {}).get("repo", {}).get("full_name") != repository:
        raise ValueError("repository identity mismatch")
    if type(pr.get("draft")) is not bool or pr.get("state") not in {"open", "closed"}:
        raise ValueError("invalid PR lifecycle evidence")
    for side in ("base", "head"):
        full_sha(pr.get(side, {}).get("sha"))
        if not isinstance(pr.get(side, {}).get("ref"), str) or not pr[side]["ref"].strip():
            raise ValueError("PR base/head ref evidence required")
    return (number, pr["head"]["ref"], pr["head"]["sha"], pr["base"]["ref"],
            pr["base"]["sha"], repository, pr["state"], pr["draft"], pr.get("merged", False))


def observe(api, number, push_base=None, *, policy=None):
    if type(number) is not int or number < 1:
        raise ValueError("positive PR number required")
    disabled = validate_policy(policy) if policy is not None else False
    prefix = f"repos/{quote(api.owner)}/{quote(api.repo)}"
    before = api._request("GET", f"{prefix}/pulls/{number}")
    before_identity = pr_identity(before, f"{api.owner}/{api.repo}", number)
    head = full_sha(before["head"]["sha"])
    runs, workflows, statuses, files = [], [], [], []
    if not disabled:
        runs = check_runs(api, prefix, head)
        workflows = workflow_runs(api, prefix, head)
        statuses = pages(api, f"{prefix}/commits/{head}/statuses")
        files = pages(api, f"{prefix}/pulls/{number}/files")
        if len(files) != before.get("changed_files") or any(
                not isinstance(x.get("filename"), str) for x in files):
            raise ValueError("complete PR changed-file evidence required")
    after = api._request("GET", f"{prefix}/pulls/{number}")
    if before_identity != pr_identity(after, f"{api.owner}/{api.repo}", number):
        raise GitHubAPIError("version_drift", "PR changed while collecting CI evidence")
    snapshot = {"schema_version": 1, "observed_at": datetime.now(timezone.utc).isoformat(),
            "repository": f"{api.owner}/{api.repo}", "pull_request": after,
            "checks_head_sha": head, "check_runs": runs, "statuses": statuses,
            "files": [x["filename"] for x in files], "workflow_runs": workflows}
    if push_base is not None and not disabled:
        push_base = full_sha(push_base)
        snapshot["push_base_sha"] = push_base
        snapshot["push_files"] = compare_files(api, prefix, push_base, head)
    return snapshot


def merge_gate(result, pr):
    """GitHub merge_state includes policy gates; draft 'blocked' is convertible."""
    mergeable, state = pr.get("mergeable"), pr.get("mergeable_state")
    result.update(git_merge_passed=False, mergeable=mergeable, mergeable_state=state,
                  mergeability_scope="current base/head textual merge only")
    if mergeable is False or state == "dirty":
        reason, action = "conflicted", "resolve_pr_conflicts"
        next_step = "Repair conflicts in the authorized PR branch, review the new fixed head, then observe and record again"
    elif mergeable is not True or not isinstance(state, str) or state not in {"clean", "blocked", "behind", "unstable", "has_hooks"}:
        reason, action = "mergeability_unknown", "refresh_pr_mergeability"
        next_step = "Reobserve the same repository/PR and current base/head after backoff; after three unchanged unknown reads reconcile API or protection state"
    else:
        result["git_merge_passed"] = True
        # blocked is often draft/review/CI policy, not a text conflict. Preserve
        # the draft conversion but never describe branch protection as passed.
        result["branch_protection_passed"] = False
        return None
    result.update(state=reason, can_finish=False, actions=[{
        "action": action, "pr": result["pr"], "head_sha": result["head_sha"],
        "base_sha": result["base_sha"], "reason": reason, "next_step": next_step,
        "retry_after_seconds": 30 if reason == "mergeability_unknown" else 300,
        "max_attempts": 3}])
    return result


def _latest(rows, key):
    selected = {}
    for row in rows:
        identifier = row.get("id")
        if type(identifier) is not int or identifier < 1:
            raise ValueError("CI evidence requires numeric run/status identity")
        group = key(row)
        if group not in selected or identifier > selected[group]["id"]:
            selected[group] = row
    return list(selected.values())


def plan(observation, policy, *, expected_repository, expected_number, expected_head=None, expected_base=None,
         expected_base_ref=None, expected_head_ref=None, at=None):
    if not isinstance(observation, dict) or observation.get("schema_version") != 1:
        raise ValueError("invalid PR observation schema")
    disabled = validate_policy(policy)
    required = list(policy["required_checks"])
    accepted = policy.get("accepted_conclusions", {})
    now = instant(at) if at else datetime.now(timezone.utc)
    age = (now - instant(observation.get("observed_at"))).total_seconds()
    if not -30 <= age <= 300:
        raise ValueError("fresh PR identity evidence required (five minutes)" if disabled else
                         "fresh PR CI evidence required (five minutes)")
    if observation.get("observation_error") is not None:
        if observation.get("repository") != expected_repository or observation.get("pr") != expected_number:
            raise ValueError("failed PR read identity mismatch")
        return {"schema_version": 1, "read_only": True, "ci_only": True,
                "repository": expected_repository, "pr": expected_number,
                "head_sha": full_sha(expected_head) if expected_head else None,
                "observed_at": observation["observed_at"], "state": "read_failed",
                "ci_passed": False, "git_merge_passed": False, "can_finish": False,
                "actions": [{"action": "refresh_pr_mergeability", "pr": expected_number,
                    "reason": "PR API read failed or identity drifted",
                    "error": observation["observation_error"], "retry_after_seconds": 30,
                    "max_attempts": 3, "next_step": "Read current PR identity and mergeability after backoff; reconcile API access after three unchanged failures"}],
                "waiting": []}
    if not disabled and policy.get("conditional_checks"):
        files = observation.get("files")
        if not isinstance(files, list) or any(not isinstance(x, str) for x in files):
            raise ValueError("changed-file evidence required for conditional checks")
        for item in policy["conditional_checks"]:
            if any(fnmatchcase(name, pattern) for name in files for pattern in item["paths"]):
                required.append(item["name"])
    pr = observation.get("pull_request")
    if not isinstance(pr, dict) or pr.get("number") != expected_number:
        raise ValueError("PR identity mismatch")
    repository = observation.get("repository")
    if repository != expected_repository or pr.get("base", {}).get("repo", {}).get("full_name") != repository:
        raise ValueError("repository identity mismatch")
    head = full_sha(pr.get("head", {}).get("sha"))
    full_sha(pr.get("base", {}).get("sha"))
    for side in ("base", "head"):
        if not isinstance(pr.get(side, {}).get("ref"), str) or not pr[side]["ref"].strip():
            raise ValueError("PR base/head ref evidence required")
    if full_sha(observation.get("checks_head_sha")) != head:
        raise ValueError("checks do not belong to current PR head")
    if type(pr.get("draft")) is not bool or pr.get("state") not in {"open", "closed"}:
        raise ValueError("invalid PR lifecycle evidence")
    result = {"schema_version": 1, "read_only": True, "ci_only": True,
              "repository": repository, "pr": expected_number, "head_sha": head,
              "base_sha": pr["base"]["sha"], "base_ref": pr["base"]["ref"],
              "head_ref": pr["head"]["ref"], "observed_at": observation["observed_at"],
              "git_merge_passed": False,
              "ci_passed": False, "can_finish": False, "actions": [], "waiting": []}

    def action(state, name, **details):
        result["state"] = state
        result["actions"] = [{"action": name, "pr": expected_number, "head_sha": head, **details}]
        return result

    if expected_head is not None and full_sha(expected_head) != head:
        return action("head_changed", "refresh_pr_evidence" if disabled else "refresh_pr_ci", previous_head=expected_head)
    drift = {side: {"expected": expected, "observed": pr[side]["ref"]}
             for side, expected in (("base", expected_base_ref), ("head", expected_head_ref))
             if expected is not None and expected != pr[side]["ref"]}
    if drift:
        return action("ref_changed", "reconcile_pr_identity", refs=drift,
                      next_step="Restore the registered PR base/head refs, or explicitly register separately authorized refs; observe and record again")
    if expected_base is not None and full_sha(expected_base) != pr["base"]["sha"]:
        return action("base_changed", "refresh_pr_evidence" if disabled else "refresh_pr_ci", previous_base=expected_base)
    if pr["state"] != "open":
        return action("closed", "reconcile_pr_state", merged=pr.get("merged", False))
    if disabled:
        blocked = merge_gate(result, pr)
        if blocked:
            return blocked
        result.update(state="user_disabled", cloud_ci="user_disabled",
                      decision_id=policy["decision_id"], reason=policy["reason"])
        if pr["draft"]:
            return action("user_disabled", "mark_pr_ready", cloud_ci="user_disabled",
                          ci_passed=False, decision_id=policy["decision_id"])
        result.update(can_finish=True, waiting=[{"reason": "await_user_merge", "pr": expected_number,
                      "cloud_ci": "user_disabled", "ci_passed": False,
                      "decision_id": policy["decision_id"]}])
        return result
    rows, statuses = observation.get("check_runs"), observation.get("statuses")
    if not isinstance(rows, list) or not isinstance(statuses, list) or any(
            not isinstance(x, dict) for x in rows + statuses):
        raise ValueError("invalid CI evidence lists")
    # A green push suite cannot hide a red PR suite with the same job name.
    # A rerun within one suite replaces only its own earlier attempt.
    for row in rows:
        if full_sha(row.get("head_sha")) != head:
            raise ValueError("check run belongs to another commit")
        if not isinstance(row.get("name"), str) or not row["name"]:
            raise ValueError("check run requires name")
    def group(row):
        suite = row.get("check_suite") or {}
        app = row.get("app") or {}
        return (suite.get("id", row["id"]), app.get("id"), row["name"])
    rows = _latest(rows, group)
    required_suites = policy.get("required_suites", [])
    if not isinstance(required_suites, list):
        raise ValueError("required_suites must be a list")
    missing_suites = []
    required_workflows = {}
    if required_suites:
        workflows = observation.get("workflow_runs")
        files = observation.get("files")
        if not isinstance(workflows, list) or not isinstance(files, list):
            raise ValueError("workflow and changed-file evidence required for suite policy")
        if any(not isinstance(w, dict) or full_sha(w.get("head_sha")) != head for w in workflows):
            raise ValueError("workflow belongs to another commit")
        for rule in required_suites:
            for event in rule["events"]:
                event_files = files
                if event == "push" and "paths" in rule:
                    event_files = observation.get("push_files")
                    if not isinstance(event_files, list) or any(not isinstance(x, str) for x in event_files):
                        raise ValueError("push changed-file evidence required for path-filtered suite policy")
                if "paths" in rule and not any(fnmatchcase(f, p) for f in event_files for p in rule["paths"]):
                    continue
                matches = [w for w in workflows
                          if w.get("path") == rule["workflow"] and w.get("event") == event and
                          type(w.get("check_suite_id")) is int and
                          (event != "pull_request" or any(isinstance(p, dict) and
                           p.get("number") == expected_number for p in w.get("pull_requests", [])))]
                suites = {w["check_suite_id"] for w in matches}
                required_workflows.update({w["id"]: w for w in matches})
                for name in rule["checks"]:
                    if not any(r["name"] == name and (r.get("check_suite") or {}).get("id") in suites
                               and (r.get("app") or {}).get("slug") == "github-actions" for r in rows):
                        missing_suites.append({"workflow": rule["workflow"], "event": event, "check": name})
    if any(not isinstance(x.get("context"), str) or not x["context"] for x in statuses):
        raise ValueError("commit status requires context")
    statuses = _latest(statuses, lambda r: r["context"])
    checks = [{"id": r["id"], "name": r["name"], "status": r.get("status"),
               "conclusion": r.get("conclusion"), "url": r.get("details_url") or r.get("html_url"),
               "source": "check_run"} for r in rows]
    checks += [{"id": r["id"], "name": r["context"],
                "status": "pending" if r.get("state") == "pending" else "completed",
                "conclusion": {"error": "failure"}.get(r.get("state"), r.get("state")),
                "url": r.get("target_url"), "source": "commit_status"} for r in statuses]
    # A rerun can start between the job listing and the workflow listing.
    # Its pending aggregate must invalidate the old successful job evidence.
    checks += [{"id": w["id"], "name": f"{w['path']} ({w['event']})",
                "status": w.get("status"), "conclusion": w.get("conclusion"),
                "url": w.get("html_url"), "source": "workflow_run"}
               for w in required_workflows.values()]
    result["checks"] = checks
    missing = sorted(set(required) - {r["name"] for r in checks})
    failed = [r for r in checks if r["conclusion"] in FAILURES]
    if failed:
        identity = [repository, expected_number, head, sorted({r["name"] for r in failed})]
        fingerprint = hashlib.sha256(json.dumps(identity, separators=(",", ":")).encode()).hexdigest()
        return action("failed", "inspect_failed_ci", checks=failed, fault_id="pr-ci-" + fingerprint,
                      next_step="Read retained failure evidence; repair in the existing owner/worktree and recheck the new fixed head")
    if missing or missing_suites:
        return action("missing", "reconcile_missing_ci", missing=missing, missing_suites=missing_suites)
    unknown = [r for r in checks if r["status"] not in RUNNING | {"completed"} or
               (r["status"] == "completed" and r["conclusion"] not in accepted.get(r["name"], ["success"]))]
    if unknown:
        return action("unknown", "reconcile_ci_evidence", checks=unknown)
    pending = [r for r in checks if r["status"] in RUNNING]
    if pending:
        return action("pending", "follow_pr_ci", checks=pending)
    result["ci_passed"] = True
    blocked = merge_gate(result, pr)
    if blocked:
        return blocked
    if pr["draft"]:
        return action("passed", "mark_pr_ready")
    result.update(state="passed", can_finish=True,
                  waiting=[{"reason": "await_user_merge", "pr": expected_number}])
    return result


def failure_evidence(api, check_id, expected_head):
    if type(check_id) is not int or check_id < 1:
        raise ValueError("positive check-run ID required")
    head = full_sha(expected_head)
    prefix = f"repos/{quote(api.owner)}/{quote(api.repo)}"
    run = api._request("GET", f"{prefix}/check-runs/{check_id}")
    if full_sha(run.get("head_sha")) != head:
        raise GitHubAPIError("version_drift", "failure evidence belongs to another commit")
    annotations = pages(api, f"{prefix}/check-runs/{check_id}/annotations")
    result = {"read_only": True, "head_sha": head, "check_run": run, "annotations": annotations}
    # Only GitHub Actions URLs identify an Actions job. Never fetch arbitrary
    # details_url values supplied by another CI provider.
    pattern = (r"https://github\.com/" + re.escape(f"{api.owner}/{api.repo}") +
               r"/actions/runs/([0-9]+)/job/([0-9]+)")
    match = re.fullmatch(pattern, run.get("details_url") or "")
    if (run.get("app") or {}).get("slug") == "github-actions" and match:
        job = api._request("GET", f"{prefix}/actions/jobs/{match[2]}")
        if (full_sha(job.get("head_sha")) != head or job.get("id") != int(match[2]) or
                job.get("run_id") != int(match[1]) or
                job.get("check_run_url") != f"https://api.github.com/{prefix}/check-runs/{check_id}"):
            raise GitHubAPIError("version_drift", "Actions job identity differs from failed check")
        result["job"] = job
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("observe", "failure-evidence"):
        p = sub.add_parser(command)
        p.add_argument("--owner", required=True)
        p.add_argument("--repo", required=True)
        if command == "observe":
            p.add_argument("--pr", type=int, required=True)
            p.add_argument("--policy", type=Path, default=Path(__file__).with_name("pr-check-policy.json"))
            p.add_argument("--push-base", help="previous pushed head SHA for event-interval path evidence")
        else:
            p.add_argument("--check-id", type=int, required=True)
            p.add_argument("--expected-head", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--observation", type=Path, required=True)
    p.add_argument("--policy", type=Path, required=True)
    p.add_argument("--repository", required=True)
    p.add_argument("--pr", type=int, required=True)
    p.add_argument("--expected-head")
    p.add_argument("--expected-base")
    p.add_argument("--expected-base-ref")
    p.add_argument("--expected-head-ref")
    p.add_argument("--at", help="offline replay only; never refreshes live evidence")
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            result = plan(json.loads(args.observation.read_text()), json.loads(args.policy.read_text()),
                          expected_repository=args.repository, expected_number=args.pr,
                          expected_head=args.expected_head, expected_base=args.expected_base,
                          expected_base_ref=args.expected_base_ref, expected_head_ref=args.expected_head_ref, at=args.at)
            if args.at:
                result["offline_replay"] = True
            code = 3 if result["actions"] else 0
        else:
            api = GitHubAPI(args.owner, args.repo)
            result = observe(api, args.pr, args.push_base, policy=json.loads(args.policy.read_text())) if args.command == "observe" else failure_evidence(
                api, args.check_id, args.expected_head)
            code = 0
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return code
    except GitHubAPIError as error:
        if args.command == "observe":
            print(json.dumps({"schema_version": 1, "repository": f"{args.owner}/{args.repo}",
                "pr": args.pr, "observed_at": datetime.now(timezone.utc).isoformat(),
                "observation_error": {"category": getattr(error, "category", "api_error")}}))
            return 2
        print(json.dumps({"read_only": True, "state": "invalid_evidence", "error": str(error)}))
        return 2
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        if args.command == "observe":
            print(json.dumps({"schema_version": 1, "repository": f"{args.owner}/{args.repo}",
                "pr": args.pr, "observed_at": datetime.now(timezone.utc).isoformat(),
                "state": "invalid_evidence", "observation_error": {"category": "invalid_evidence"}}))
            return 2
        print(json.dumps({"read_only": True, "state": "invalid_evidence", "error": str(error)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
