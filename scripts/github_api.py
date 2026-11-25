#!/usr/bin/env python3
"""Small, persistent GitHub REST entry point for the ESPocket project.

The module deliberately uses only the Python standard library.  Reads are
available for repository, pull request, ref and check-run inspection.  PR
writes are guarded by explicit immutable base/head SHAs and a batch marker;
the caller must opt in to the write operation and this module never merges.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import errno
import json
import os
import re
import socket
import sys
from typing import Any, Callable, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener


API_ROOT = "https://api.github.com"
BATCH_PREFIX = "<!-- espocket-batch:"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, "redirect refused", headers, fp)


class GitHubAPIError(RuntimeError):
    """An actionable, non-secret API failure."""

    def __init__(self, category: str, message: str, *, status: int | None = None):
        super().__init__(message)
        self.category = category
        self.status = status


def _network_failure_category(error: BaseException) -> str:
    """Map a transport failure to a safe, actionable category.

    ``URLError`` stores the original socket failure in ``reason``.  Walk that
    cause without exposing its text so callers can distinguish DNS, timeout,
    permission and other transport failures while the exception chain remains
    available for local auditing.
    """
    seen: set[int] = set()
    pending: list[BaseException] = [error]
    while pending:
        current = pending.pop(0)
        if id(current) in seen:
            continue
        seen.add(id(current))
        current_errno = getattr(current, "errno", None)
        if isinstance(current, (TimeoutError, socket.timeout)) or current_errno == errno.ETIMEDOUT:
            return "timeout"
        if isinstance(current, socket.gaierror):
            return "dns"
        if isinstance(current, PermissionError) or current_errno in {
            errno.EACCES,
            errno.EPERM,
        }:
            return "permission"
        reason = getattr(current, "reason", None)
        if isinstance(reason, BaseException):
            pending.append(reason)
        cause = getattr(current, "__cause__", None)
        if isinstance(cause, BaseException):
            pending.append(cause)
    return "transport"


def _network_failure_message(category: str) -> str:
    return {
        "permission": "GitHub network permission denied",
        "dns": "GitHub DNS lookup failed",
        "timeout": "GitHub network request timed out",
        "transport": "GitHub network transport failed",
    }[category]


@dataclass(frozen=True)
class RefState:
    name: str
    sha: str


class GitHubAPI:
    def __init__(
        self,
        owner: str,
        repo: str,
        *,
        token: str | None = None,
        opener: Callable[..., Any] | None = None,
        api_root: str = API_ROOT,
        timeout: float = 30.0,
    ) -> None:
        self.owner = owner
        self.repo = repo
        self.token = token if token is not None else os.environ.get("GITHUB_API_TOKEN")
        self.opener = opener or build_opener(_NoRedirect()).open
        self.api_root = api_root.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, payload: Mapping[str, Any] | None = None) -> Any:
        if not self.token:
            raise GitHubAPIError("authentication", "GITHUB_API_TOKEN is not set")
        url = f"{self.api_root}/{path.lstrip('/')}"
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            url,
            data=body,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                **({"Content-Type": "application/json"} if body is not None else {}),
            },
        )
        try:
            response = self.opener(request, timeout=self.timeout)
            raw = response.read()
            if not raw:
                return None
            try:
                return json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise GitHubAPIError("protocol", "GitHub returned invalid JSON") from exc
        except HTTPError as exc:
            # Never include the response body: it may echo request or account data.
            category = {
                401: "authentication",
                403: "permission",
                404: "not_found",
                409: "conflict",
                429: "rate_limit",
            }.get(exc.code, "http" if exc.code < 500 else "server")
            raise GitHubAPIError(category, f"GitHub HTTP {exc.code}", status=exc.code) from exc
        except URLError as exc:
            category = _network_failure_category(exc)
            raise GitHubAPIError(category, _network_failure_message(category)) from exc
        except TimeoutError as exc:
            raise GitHubAPIError("timeout", _network_failure_message("timeout")) from exc
        except OSError as exc:
            category = _network_failure_category(exc)
            raise GitHubAPIError(category, _network_failure_message(category)) from exc

    def repository(self) -> Mapping[str, Any]:
        return self._request("GET", f"repos/{quote(self.owner)}/{quote(self.repo)}")

    def issues(self, *, state: str = "open", labels: Sequence[str] | None = None) -> list[Mapping[str, Any]]:
        """Read repository issues, excluding pull requests at the adapter boundary.

        GitHub exposes pull requests through the issues endpoint. Callers that
        consume Matt issues must not accidentally treat a PR as a task, so the
        filter is applied here while preserving the raw issue payload.
        """
        items: list[Mapping[str, Any]] = []
        query = f"state={quote(state)}&per_page=100"
        if labels:
            query += f"&labels={quote(','.join(labels))}"
        for page in range(1, 101):
            result = self._request(
                "GET",
                f"repos/{quote(self.owner)}/{quote(self.repo)}/issues?{query}&page={page}",
            )
            if not isinstance(result, list):
                raise GitHubAPIError("protocol", "GitHub issue response was not a list")
            items.extend(
                item for item in result
                if isinstance(item, Mapping) and not isinstance(item.get("pull_request"), Mapping)
            )
            if len(result) < 100:
                return items
        raise GitHubAPIError("protocol", "issue listing exceeded pagination safety limit")

    def issue(self, number: int) -> Mapping[str, Any]:
        if type(number) is not int or number < 1:
            raise ValueError("positive issue number required")
        result = self._request("GET", f"repos/{quote(self.owner)}/{quote(self.repo)}/issues/{number}")
        if not isinstance(result, Mapping) or isinstance(result.get("pull_request"), Mapping):
            raise GitHubAPIError("protocol", "GitHub issue response was not an issue")
        return result

    def labels(self) -> list[Mapping[str, Any]]:
        items: list[Mapping[str, Any]] = []
        for page in range(1, 101):
            result = self._request(
                "GET",
                f"repos/{quote(self.owner)}/{quote(self.repo)}/labels?per_page=100&page={page}",
            )
            if not isinstance(result, list):
                raise GitHubAPIError("protocol", "GitHub label response was not a list")
            items.extend(item for item in result if isinstance(item, Mapping))
            if len(result) < 100:
                return items
        raise GitHubAPIError("protocol", "label listing exceeded pagination safety limit")

    def create_label(self, name: str, *, color: str, description: str, write: bool = False) -> Mapping[str, Any]:
        if not name or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,49}", name):
            raise ValueError("label name must be 1-50 safe characters")
        if not re.fullmatch(r"[0-9a-fA-F]{6}", color):
            raise ValueError("label color must be a six-digit hex value")
        existing = [item for item in self.labels() if item.get("name") == name]
        if len(existing) > 1:
            raise GitHubAPIError("conflict", f"multiple GitHub labels named {name!r}")
        if existing:
            return existing[0]
        planned = {"planned": "create-label", "name": name, "color": color, "description": description}
        if not write:
            return planned
        result = self._request(
            "POST",
            f"repos/{quote(self.owner)}/{quote(self.repo)}/labels",
            {"name": name, "color": color, "description": description},
        )
        if not isinstance(result, Mapping) or result.get("name") != name:
            raise GitHubAPIError("protocol", "created GitHub label did not confirm its name")
        return result

    def create_issue(
        self, *, title: str, body: str, labels: Sequence[str], write: bool = False
    ) -> Mapping[str, Any]:
        if not title.strip() or len(title) > 256:
            raise ValueError("issue title must be 1-256 characters")
        if not body.strip():
            raise ValueError("issue body must not be empty")
        if any(not isinstance(label, str) or not label for label in labels):
            raise ValueError("issue labels must be non-empty strings")
        planned = {"planned": "create-issue", "title": title, "labels": list(labels)}
        if not write:
            return planned
        result = self._request(
            "POST",
            f"repos/{quote(self.owner)}/{quote(self.repo)}/issues",
            {"title": title, "body": body, "labels": list(labels)},
        )
        if not isinstance(result, Mapping) or not isinstance(result.get("number"), int):
            raise GitHubAPIError("protocol", "created GitHub issue did not confirm its number")
        return result

    def update_issue(self, number: int, *, state: str | None = None, labels: Sequence[str] | None = None, write: bool = False) -> Mapping[str, Any]:
        issue = self.issue(number)
        payload: dict[str, Any] = {}
        if state is not None:
            if state not in {"open", "closed"}:
                raise ValueError("issue state must be open or closed")
            payload["state"] = state
        if labels is not None:
            payload["labels"] = list(labels)
        planned = {"planned": "update-issue", "number": number, **payload}
        if not write:
            return planned
        result = self._request("PATCH", f"repos/{quote(self.owner)}/{quote(self.repo)}/issues/{number}", payload)
        if not isinstance(result, Mapping) or result.get("number") != number:
            raise GitHubAPIError("protocol", "updated GitHub issue did not confirm its number")
        return result

    def pull_requests(self, *, state: str = "open", head: str | None = None) -> list[Mapping[str, Any]]:
        items: list[Mapping[str, Any]] = []
        for page in range(1, 101):
            path = f"repos/{quote(self.owner)}/{quote(self.repo)}/pulls?state={quote(state)}&per_page=100&page={page}"
            if head:
                path += f"&head={quote(head)}"
            result = self._request("GET", path)
            if not isinstance(result, list):
                raise GitHubAPIError("protocol", "GitHub pull request response was not a list")
            items.extend(x for x in result if isinstance(x, Mapping))
            if len(result) < 100:
                return items
        raise GitHubAPIError("protocol", "pull request listing exceeded pagination safety limit")

    def ref(self, name: str) -> RefState:
        ref_name = name.removeprefix("refs/").removeprefix("heads/")
        result = self._request("GET", f"repos/{quote(self.owner)}/{quote(self.repo)}/git/ref/heads/{quote(ref_name)}")
        try:
            return RefState(ref_name, str(result["object"]["sha"]))
        except (KeyError, TypeError) as exc:
            raise GitHubAPIError("protocol", "GitHub ref response lacked an object SHA") from exc

    def check_runs(self, sha: str) -> Mapping[str, Any]:
        all_runs: list[Any] = []
        total: int | None = None
        for page in range(1, 101):
            result = self._request("GET", f"repos/{quote(self.owner)}/{quote(self.repo)}/commits/{quote(sha)}/check-runs?per_page=100&page={page}")
            if not isinstance(result, Mapping) or not isinstance(result.get("check_runs"), list):
                raise GitHubAPIError("protocol", "GitHub check-run response was not an object")
            page_total = result.get("total_count")
            if type(page_total) is not int or page_total < 0:
                raise GitHubAPIError("protocol", "GitHub check-run total_count must be a nonnegative integer")
            # A changed total is not a coherent snapshot, even when it shrinks
            # to the collected count. Let the caller refresh the whole listing.
            if total is not None and page_total != total:
                raise GitHubAPIError("protocol", "GitHub check-run total_count changed during pagination")
            total = page_total
            all_runs.extend(result["check_runs"])
            if len(all_runs) > total:
                raise GitHubAPIError("protocol", "GitHub check-run listing exceeded total_count")
            if len(all_runs) == total:
                return {**result, "check_runs": all_runs, "total_count": total}
            if len(result["check_runs"]) < 100:
                raise GitHubAPIError("protocol", "GitHub check-run pagination ended before total_count was satisfied")
        raise GitHubAPIError("protocol", "check-run listing exceeded pagination safety limit")

    @staticmethod
    def batch_marker(batch: str) -> str:
        if not batch or any(ch.isspace() for ch in batch) or len(batch) > 120:
            raise ValueError("batch must be a non-empty, whitespace-free identifier")
        return f"{BATCH_PREFIX}{batch} -->"

    def _same_batch(self, prs: Sequence[Mapping[str, Any]], batch: str) -> list[Mapping[str, Any]]:
        marker = self.batch_marker(batch)
        return [pr for pr in prs if marker in str(pr.get("body") or "")]

    def pull_request(self, number: int) -> Mapping[str, Any]:
        if type(number) is not int or number < 1:
            raise ValueError("positive PR number required")
        return self._request("GET", f"repos/{quote(self.owner)}/{quote(self.repo)}/pulls/{number}")

    def release_observation(self, head: str) -> Mapping[str, Any]:
        """Read current refs and effective protection; errors remain blockers."""
        from datetime import datetime, timezone
        main, release, develop = self.ref("main"), self.ref(head), self.ref("develop")
        prefix = f"repos/{quote(self.owner)}/{quote(self.repo)}"
        protection = self._request("GET", prefix + "/branches/main/protection")
        rules = []
        for page in range(1, 101):
            items = self._request("GET", prefix + f"/rules/branches/main?per_page=100&page={page}")
            if not isinstance(items, list):
                raise GitHubAPIError("protocol", "Effective rules response must be a list")
            rules.extend(items)
            if len(items) < 100:
                break
        else:
            raise GitHubAPIError("protocol", "Effective rules exceeded pagination bound")
        return {"observed_at": datetime.now(timezone.utc).isoformat(),
                "repository": f"{self.owner}/{self.repo}", "main": main.sha,
                "head": release.sha, "develop": develop.sha,
                "protection": protection, "rules": rules, "checks": self.check_runs(release.sha)}

    def protected_pr(self, *, base: str, write: bool = False, **kwargs: Any) -> Mapping[str, Any]:
        """Development PR entry. Product main writes require the release gate."""
        if write and base.removeprefix("refs/").removeprefix("heads/") == "main":
            raise GitHubAPIError("release_gate", "Main publication requires integration release-publish evidence gate")
        return self._protected_pr(base=base, write=write, **kwargs)

    def _protected_pr(
        self,
        *,
        base: str,
        head: str,
        base_sha: str,
        head_sha: str,
        batch: str,
        title: str,
        body: str,
        draft: bool | None = None,
        write: bool = False,
    ) -> Mapping[str, Any]:
        """Find/reuse or create/update a PR after an immutable ref check.

        `write=False` is a read-only planning operation.  With `write=True`,
        current refs are checked immediately before the single create/update
        request. REST updates preserve draft/ready; explicit conversions are
        rejected because the REST PATCH endpoint does not support them.
        A merge endpoint is intentionally absent.
        """
        if draft is not None and type(draft) is not bool:
            raise ValueError("draft must be a boolean or None")
        marker = self.batch_marker(batch)
        if not base_sha or not head_sha:
            raise ValueError("base_sha and head_sha are required full SHAs")
        if len(base_sha) != 40 or len(head_sha) != 40:
            raise ValueError("base_sha and head_sha must be 40-character SHAs")
        current_base, current_head = self.ref(base), self.ref(head)
        if current_base.sha != base_sha or current_head.sha != head_sha:
            raise GitHubAPIError("version_drift", "base or head ref changed before PR operation")
        prs = self.pull_requests(state="all", head=f"{self.owner}:{head}")
        matches = self._same_batch(prs, batch)
        same_head = [pr for pr in prs if str((pr.get("head") or {}).get("ref")) == head and str((pr.get("base") or {}).get("ref")) == base]
        if any(str(pr.get("state")) == "open" and marker not in str(pr.get("body") or "") for pr in same_head):
            raise GitHubAPIError("conflict", "an open pull request already uses this base/head without the batch marker")
        if len(matches) > 1:
            raise GitHubAPIError("conflict", "multiple pull requests carry the same batch marker")
        if not write:
            return matches[0] if matches else {"planned": "create", "base": base, "head": head, "batch": batch}
        # Re-check refs immediately before the mutating request.
        current_base, current_head = self.ref(base), self.ref(head)
        if current_base.sha != base_sha or current_head.sha != head_sha:
            raise GitHubAPIError("version_drift", "base or head ref changed before PR write")
        if matches:
            existing = matches[0]
            existing_base, existing_head = existing.get("base") or {}, existing.get("head") or {}
            if existing.get("state") != "open" or existing.get("merged"):
                raise GitHubAPIError("conflict", "a closed or merged pull request cannot be reused for a write")
            expected_full_name = f"{self.owner}/{self.repo}"
            base_repo = (existing_base.get("repo") or {}).get("full_name")
            head_repo = (existing_head.get("repo") or {}).get("full_name")
            if (existing_base.get("ref") != base or existing_head.get("ref") != head
                    or base_repo != expected_full_name or head_repo != expected_full_name):
                raise GitHubAPIError("conflict", "existing batch pull request has different base/head identity")
            if existing_base.get("sha") != base_sha:
                raise GitHubAPIError("version_drift", "existing pull request base SHA differs")
            if existing_head.get("sha") != head_sha:
                raise GitHubAPIError("version_drift", "existing pull request head SHA differs")
            number = matches[0].get("number")
            if not isinstance(number, int):
                raise GitHubAPIError("protocol", "existing pull request lacked a number")
            payload = {"title": title, "body": f"{self.batch_marker(batch)}\n{body}", "base": base}
            # GitHub REST supports draft only when creating a PR. PATCH cannot
            # convert readiness. Refuse a requested transition before any write;
            # omission on PATCH preserves the existing draft/ready state.
            current_draft = existing.get("draft")
            if type(current_draft) is not bool:
                raise GitHubAPIError("protocol", "existing pull request lacked a draft state")
            if draft is not None and draft != current_draft:
                raise GitHubAPIError("unsupported", "REST cannot convert pull request draft state; use a supported readiness transition")
            result = self._request(
                "PATCH",
                f"repos/{quote(self.owner)}/{quote(self.repo)}/pulls/{number}",
                payload,
            )
            if not isinstance(result, Mapping) or result.get("draft") is not current_draft:
                raise GitHubAPIError("version_drift", "pull request draft state changed during update; refresh before continuing")
            return result
        payload = {"title": title, "body": f"{self.batch_marker(batch)}\n{body}", "head": head, "base": base}
        if draft is not None:
            payload["draft"] = draft
        result = self._request(
            "POST",
            f"repos/{quote(self.owner)}/{quote(self.repo)}/pulls",
            payload,
        )
        if draft is not None and (not isinstance(result, Mapping) or result.get("draft") is not draft):
            raise GitHubAPIError("protocol", "created pull request did not confirm requested draft state")
        return result


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--repo", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("repo")
    prs = sub.add_parser("prs")
    prs.add_argument("--state", default="open")
    prs.add_argument("--head")
    issues = sub.add_parser("issues")
    issues.add_argument("--state", default="open")
    issues.add_argument("--label", action="append", default=[])
    issue = sub.add_parser("issue")
    issue.add_argument("number", type=int)
    ref = sub.add_parser("ref")
    ref.add_argument("name")
    checks = sub.add_parser("checks")
    checks.add_argument("sha")
    write = sub.add_parser("pr")
    for arg in ("base", "head", "base-sha", "head-sha", "batch", "title"):
        write.add_argument(f"--{arg}", required=True)
    write.add_argument("--body-file", required=True, help="file containing PR body")
    write.add_argument("--draft", action="store_const", const=True, default=None,
                       help="create a draft or require an existing draft; REST readiness conversions are refused")
    write.add_argument("--write", action="store_true", help="perform protected create/update; otherwise plan only")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    api = GitHubAPI(args.owner, args.repo)
    try:
        if args.command == "repo":
            result = api.repository()
        elif args.command == "prs":
            result = api.pull_requests(state=args.state, head=args.head)
        elif args.command == "issues":
            result = api.issues(state=args.state, labels=args.label)
        elif args.command == "issue":
            result = api.issue(args.number)
        elif args.command == "ref":
            result = api.ref(args.name)
        elif args.command == "checks":
            result = api.check_runs(args.sha)
        else:
            try:
                body = open(args.body_file, encoding="utf-8").read()
            except OSError as exc:
                raise ValueError(f"cannot read body file: {exc}") from exc
            result = api.protected_pr(
                base=args.base, head=args.head, base_sha=args.base_sha,
                head_sha=args.head_sha, batch=args.batch, title=args.title,
                body=body, draft=args.draft, write=args.write,
            )
        print(json.dumps(result.__dict__ if isinstance(result, RefState) else result, indent=2, sort_keys=True))
        return 0
    except (GitHubAPIError, ValueError) as exc:
        print(f"error[{getattr(exc, 'category', 'input')}]: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
