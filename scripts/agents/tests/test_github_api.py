import io
import errno
import json
from pathlib import Path
import socket
import sys
import unittest
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from github_api import GitHubAPI, GitHubAPIError


class Response:
    def __init__(self, value):
        self.value = value

    def read(self):
        return json.dumps(self.value).encode()


class FakeOpener:
    def __init__(self, responses=None, error=None):
        self.responses = list(responses or [])
        self.error = error
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        if self.error:
            raise self.error
        return Response(self.responses.pop(0))


class GitHubAPITests(unittest.TestCase):
    def test_main_adapter_cannot_bypass_release_gate(self):
        for base in ("main", "heads/main", "refs/heads/main"):
            opener = FakeOpener()
            api = GitHubAPI("o", "r", token="test", opener=opener)
            with self.assertRaises(GitHubAPIError) as failure:
                api.protected_pr(base=base, head="release/A", base_sha="a" * 40,
                    head_sha="b" * 40, batch="A", title="A", body="A", write=True)
            self.assertEqual(failure.exception.category, "release_gate")
            self.assertEqual(opener.requests, [])

    def test_missing_token_is_classified_without_request(self):
        api = GitHubAPI("o", "r", token="", opener=FakeOpener())
        with self.assertRaisesRegex(GitHubAPIError, "GITHUB_API_TOKEN") as ctx:
            api.repository()
        self.assertEqual(ctx.exception.category, "authentication")

    def test_http_and_network_errors_are_classified(self):
        response = HTTPError("https://example", 403, "forbidden", {}, io.BytesIO(b"secret"))
        with self.assertRaises(GitHubAPIError) as ctx:
            GitHubAPI("o", "r", token="x", opener=FakeOpener(error=response)).repository()
        self.assertEqual((ctx.exception.category, ctx.exception.status), ("permission", 403))
        with self.assertRaises(GitHubAPIError) as ctx:
            GitHubAPI("o", "r", token="x", opener=FakeOpener(error=URLError("offline"))).repository()
        self.assertEqual(ctx.exception.category, "transport")

    def test_network_failure_categories_preserve_safe_cause_audit(self):
        fixtures = (
            (URLError(socket.gaierror(8, "resolver detail")), "dns"),
            (URLError(socket.timeout("socket detail")), "timeout"),
            (URLError(PermissionError(errno.EPERM, "permission detail")), "permission"),
            (URLError(OSError(errno.ECONNRESET, "transport detail")), "transport"),
        )
        for failure, category in fixtures:
            with self.subTest(category=category):
                with self.assertRaises(GitHubAPIError) as ctx:
                    GitHubAPI("o", "r", token="x", opener=FakeOpener(error=failure)).repository()
                self.assertEqual(ctx.exception.category, category)
                self.assertIs(ctx.exception.__cause__, failure)
                self.assertNotIn("detail", str(ctx.exception))

    def test_direct_os_failures_are_classified(self):
        for failure, category in (
            (socket.gaierror(8, "resolver detail"), "dns"),
            (TimeoutError("timeout detail"), "timeout"),
            (OSError(errno.ETIMEDOUT, "timeout detail"), "timeout"),
            (PermissionError(errno.EACCES, "permission detail"), "permission"),
            (OSError(errno.ECONNRESET, "transport detail"), "transport"),
        ):
            with self.subTest(category=category):
                with self.assertRaises(GitHubAPIError) as ctx:
                    GitHubAPI("o", "r", token="x", opener=FakeOpener(error=failure)).repository()
                self.assertEqual(ctx.exception.category, category)
                self.assertNotIn("detail", str(ctx.exception))

    def test_label_and_issue_writes_are_explicit(self):
        opener = FakeOpener([
            [],
            {"name": "ready-for-agent"},
            {"number": 9, "title": "Task", "state": "open"},
        ])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        self.assertEqual(api.create_label("ready-for-agent", color="1d76db", description="work"),
                         {"planned": "create-label", "name": "ready-for-agent", "color": "1d76db", "description": "work"})
        self.assertEqual(api.create_issue(title="Task", body="body", labels=("ready-for-agent",)),
                         {"planned": "create-issue", "title": "Task", "labels": ["ready-for-agent"]})
        self.assertEqual(api.update_issue(9, state="closed"),
                         {"planned": "update-issue", "number": 9, "state": "closed"})
        self.assertEqual(len(opener.requests), 2)
        self.assertTrue(all(request.method == "GET" for request in opener.requests))

    def test_issues_excludes_pull_requests_and_supports_labels(self):
        opener = FakeOpener([[
            {"number": 1, "title": "issue", "state": "open"},
            {"number": 2, "title": "pr", "state": "open", "pull_request": {"url": "x"}},
        ]])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        issues = api.issues(state="all", labels=("ready-for-agent", "priority:0"))
        self.assertEqual([item["number"] for item in issues], [1])
        self.assertIn("/issues?state=all&per_page=100&labels=ready-for-agent%2Cpriority%3A0&page=1", opener.requests[0].full_url)

    def test_issue_rejects_pull_request_payload(self):
        opener = FakeOpener([{"number": 2, "pull_request": {"url": "x"}}])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        with self.assertRaises(GitHubAPIError) as ctx:
            api.issue(2)
        self.assertEqual(ctx.exception.category, "protocol")

    def test_check_runs_and_ref_parsing(self):
        opener = FakeOpener([
            {"object": {"sha": "a" * 40}},
            {"total_count": 1, "check_runs": [{"name": "build", "conclusion": "success"}]},
        ])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        self.assertEqual(api.ref("refs/heads/main").sha, "a" * 40)
        self.assertEqual(api.check_runs("a" * 40)["total_count"], 1)

    def test_version_drift_is_rejected_before_write(self):
        opener = FakeOpener([
            {"object": {"sha": "b" * 40}},
            {"object": {"sha": "h" * 40}},
        ])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        with self.assertRaises(GitHubAPIError) as ctx:
            api.protected_pr(base="develop", head="feature", base_sha="a" * 40,
                             head_sha="h" * 40, batch="b1", title="t", body="body", write=True)
        self.assertEqual(ctx.exception.category, "version_drift")
        self.assertEqual(len(opener.requests), 2)

    def test_same_batch_is_reused_and_conflicts_are_rejected(self):
        marker = "<!-- espocket-batch:b1 -->"
        common = [{"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}}]
        existing = [{"number": 7, "body": marker, "state": "open", "merged": False, "draft": False,
                     "base": {"ref": "develop", "sha": "a" * 40},
                     "head": {"ref": "feature", "sha": "h" * 40},
                     "base": {"ref": "develop", "sha": "a" * 40,
                              "repo": {"full_name": "o/r"}},
                     "head": {"ref": "feature", "sha": "h" * 40,
                              "repo": {"full_name": "o/r"}}}]
        opener = FakeOpener(common + [existing] + common + [{"number": 7, "body": marker, "draft": False}])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        result = api.protected_pr(base="develop", head="feature", base_sha="a" * 40,
                                  head_sha="h" * 40, batch="b1", title="t", body="body", write=True)
        self.assertEqual(result["number"], 7)
        self.assertEqual(opener.requests[-1].method, "PATCH")

        conflict_opener = FakeOpener(common + [[{"number": 1, "body": marker}, {"number": 2, "body": marker}]])
        with self.assertRaisesRegex(GitHubAPIError, "multiple"):
            GitHubAPI("o", "r", token="x", opener=conflict_opener).protected_pr(
                base="develop", head="feature", base_sha="a" * 40, head_sha="h" * 40,
                batch="b1", title="t", body="body", write=True)

    def test_open_unmarked_same_head_is_conflict(self):
        opener = FakeOpener([
            {"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}},
            [{"number": 3, "state": "open", "body": "other", "base": {"ref": "develop"}, "head": {"ref": "feature"}}],
        ])
        with self.assertRaisesRegex(GitHubAPIError, "already uses"):
            GitHubAPI("o", "r", token="x", opener=opener).protected_pr(
                base="develop", head="feature", base_sha="a" * 40, head_sha="h" * 40,
                batch="b1", title="t", body="body", write=True)

    def test_batch_marker_is_exact(self):
        opener = FakeOpener([
            {"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}},
            [{"number": 3, "state": "open", "body": "<!-- espocket-batch:b10 -->",
              "base": {"ref": "develop"}, "head": {"ref": "feature"}}],
        ])
        with self.assertRaisesRegex(GitHubAPIError, "already uses"):
            GitHubAPI("o", "r", token="x", opener=opener).protected_pr(
                base="develop", head="feature", base_sha="a" * 40, head_sha="h" * 40,
                batch="b1", title="t", body="body", write=True)

    def test_explicit_sha_is_required(self):
        api = GitHubAPI("o", "r", token="x", opener=FakeOpener())
        with self.assertRaises(ValueError):
            api.protected_pr(base="develop", head="feature", base_sha="", head_sha="h" * 40,
                             batch="b1", title="t", body="body")

    def test_create_payload_carries_draft_flag(self):
        common = [{"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}}]
        opener = FakeOpener(common + [[]] + common + [{"number": 9, "draft": True}])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        api.protected_pr(base="develop", head="feature", base_sha="a" * 40,
                         head_sha="h" * 40, batch="b1", title="t", body="body",
                         write=True, draft=True)
        self.assertEqual(json.loads(opener.requests[-1].data)["draft"], True)

    def test_omitted_draft_preserves_state_and_patch_omits_flag(self):
        marker = "<!-- espocket-batch:b1 -->"
        common = [{"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}}]
        existing = [{"number": 7, "body": marker, "state": "open", "merged": False, "draft": False,
                     "base": {"ref": "develop", "sha": "a" * 40, "repo": {"full_name": "o/r"}},
                     "head": {"ref": "feature", "sha": "h" * 40, "repo": {"full_name": "o/r"}}}]
        opener = FakeOpener(common + [existing] + common + [{"number": 7, "draft": False}])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        api.protected_pr(base="develop", head="feature", base_sha="a" * 40,
                         head_sha="h" * 40, batch="b1", title="t", body="body", write=True)
        self.assertNotIn("draft", json.loads(opener.requests[-1].data))


if __name__ == "__main__":
    unittest.main()
